import { Link, useNavigate } from 'react-router-dom';
import { HiArrowSmRight, HiCalendar, HiChartBar, HiChatAlt2, HiCog, HiDocumentText, HiQuestionMarkCircle, HiStar, HiUser, HiUserGroup } from 'react-icons/hi';
import { useAuth } from '../context/AuthContext';
import { useTheme } from './ThemeProvider';
import { FaMoon, FaSun } from 'react-icons/fa';

const adminItems = [
  { tab: 'pages', label: 'Pages', icon: HiCog, badge: 'CMS' },
  { tab: 'posts', label: 'Posts', icon: HiDocumentText },
  { tab: 'projects', label: 'Projects', icon: HiChartBar },
  { tab: 'awards', label: 'Awards', icon: HiStar },
  { tab: 'experiences', label: 'Experience', icon: HiUserGroup },
  { tab: 'comments', label: 'Comments', icon: HiChatAlt2 },
  { tab: 'bookings', label: 'Bookings', icon: HiCalendar },
  { tab: 'feedback', label: 'Feedback', icon: HiDocumentText },
  { tab: 'faqs', label: 'FAQs', icon: HiQuestionMarkCircle },
  { tab: 'analytics', label: 'Analytics', icon: HiChartBar },
];

function NavItem({ to, active, icon: Icon, label, badge }) {
  return (
    <Link
      to={to}
      className="flex items-center gap-3 rounded-md px-3 py-2 text-sm no-underline transition-all"
      style={{
        color: active ? 'var(--accent)' : 'var(--text2)',
        background: active ? 'var(--glow2)' : 'transparent',
        border: active ? '1px solid var(--border-a)' : '1px solid transparent',
      }}
    >
      <Icon className="text-base" />
      <span className="flex-1">{label}</span>
      {badge && <span className="rounded-full px-2 py-0.5 text-[10px] font-bold" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>{badge}</span>}
    </Link>
  );
}

export default function DashSidebar({ activeTab = 'profile' }) {
  const { user, isAdmin, signout } = useAuth();
  const { theme, toggle } = useTheme();
  const navigate = useNavigate();

  const handleSignout = async () => {
    await signout();
    navigate('/');
  };

  return (
    <aside className="border-b p-4 md:border-b-0 md:border-r" style={{ background: 'var(--bg1)', borderColor: 'var(--border)' }}>
      <div className="mb-5 flex items-center gap-3 rounded-lg p-3" style={{ background: 'var(--bg2)', border: '1px solid var(--border)' }}>
        <div className="grid h-10 w-10 place-items-center rounded-lg font-serif italic" style={{ background: 'var(--accent)', color: 'var(--bg)' }}>BL</div>
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold">{user?.name || user?.username || 'Brian Lupao'}</div>
          <div className="text-[11px]" style={{ color: 'var(--text2)' }}>{isAdmin ? 'Portfolio admin' : 'Signed in'}</div>
        </div>
      </div>

      <div className="mb-3 text-[10px] uppercase tracking-[.18em]" style={{ color: 'var(--text3)' }}>Workspace</div>
      <nav className="static z-auto mb-5 flex h-auto flex-col gap-2 border-0 bg-transparent p-0 backdrop-blur-0">
        <NavItem to="/dashboard?tab=profile" active={activeTab === 'profile'} icon={HiUser} label="Profile" />
        {isAdmin && adminItems.map((item) => (
          <NavItem key={item.tab} to={`/dashboard?tab=${item.tab}`} active={activeTab === item.tab} icon={item.icon} label={item.label} badge={item.badge} />
        ))}
      </nav>

      <div className="mt-auto grid gap-2 border-t pt-4" style={{ borderColor: 'var(--border)' }}>
        <button type="button" onClick={toggle} className="flex items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-semibold transition-all hover:-translate-y-px" style={{ background: 'var(--accent)', color: 'var(--bg)', border: '1px solid var(--accent)' }}>
          {theme === 'dark' ? <FaSun /> : <FaMoon />}
          {theme === 'dark' ? 'Light mode' : 'Dark mode'}
        </button>
        <button type="button" onClick={handleSignout} className="flex items-center justify-center gap-2 rounded-md border px-3 py-2 text-sm font-semibold transition-all hover:-translate-y-px" style={{ borderColor: 'var(--border-a)', color: 'var(--accent)', background: 'var(--glow2)' }}>
          <HiArrowSmRight /> Sign out
        </button>
      </div>
    </aside>
  );
}
