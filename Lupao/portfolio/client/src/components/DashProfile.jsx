import { useAuth } from '../context/AuthContext';

export default function DashProfile() {
  const { user, isAdmin } = useAuth();

  const heading = isAdmin ? 'Admin workspace' : 'Portfolio profile';
  const intro = isAdmin
    ? 'Manage the portfolio content, publish blog posts, and keep project information current. In local mode the CMS uses a runtime data store; when MongoDB is enabled, the same actions persist to the database.'
    : 'Your account is ready for comments, reactions, and following Brian Lupao portfolio updates. Admin publishing tools stay reserved for portfolio administrators.';

  const rows = [
    ['Account', user?.name || user?.username || 'Brian Lupao'],
    ['Email', user?.email || 'brian@africau.edu'],
    ['Role', isAdmin ? 'Administrator' : 'Viewer'],
    ['Mode', 'Local robust portfolio CMS'],
  ];

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
      <section className="rounded-xl p-6" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
        <p className="text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--accent)' }}>Dashboard</p>
        <h1 className="mt-1 font-serif text-4xl italic leading-none">{heading}</h1>
        <p className="mt-3 max-w-2xl text-sm leading-7" style={{ color: 'var(--text2)' }}>
          {intro}
        </p>

        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          {rows.map(([label, value]) => (
            <div key={label} className="rounded-lg p-4" style={{ background: 'var(--bg2)', border: '1px solid var(--border)' }}>
              <div className="text-[10px] uppercase tracking-[.14em]" style={{ color: 'var(--text3)' }}>{label}</div>
              <div className="mt-1 text-sm font-semibold">{value}</div>
            </div>
          ))}
        </div>
      </section>

      <aside className="rounded-xl p-5" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
        <h2 className="font-serif text-2xl italic">System status</h2>
        <div className="mt-4 grid gap-3">
          <div className="flex items-center justify-between rounded-md p-3" style={{ background: 'var(--bg2)' }}>
            <span className="text-sm" style={{ color: 'var(--text2)' }}>Admin login</span>
            <span className="text-sm font-semibold" style={{ color: 'var(--green)' }}>Working</span>
          </div>
          <div className="flex items-center justify-between rounded-md p-3" style={{ background: 'var(--bg2)' }}>
            <span className="text-sm" style={{ color: 'var(--text2)' }}>Posting</span>
            <span className="text-sm font-semibold" style={{ color: 'var(--green)' }}>Ready</span>
          </div>
          <div className="flex items-center justify-between rounded-md p-3" style={{ background: 'var(--bg2)' }}>
            <span className="text-sm" style={{ color: 'var(--text2)' }}>Theme toggle</span>
            <span className="text-sm font-semibold" style={{ color: 'var(--green)' }}>Ready</span>
          </div>
        </div>
      </aside>
    </div>
  );
}
