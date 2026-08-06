import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import usePageTheme from '../hooks/usePageTheme';
import DashSidebar from '../components/DashSidebar';
import DashProfile from '../components/DashProfile';
import DashPosts from '../components/DashPosts';
import DashProjects from '../components/DashProjects';
import DashAwards from '../components/DashAwards';
import DashExperiences from '../components/DashExperiences';
import DashPages from '../components/DashPages';
import DashComments from '../components/DashComments';
import DashBookings from '../components/DashBookings';
import DashFeedback from '../components/DashFeedback';
import DashFaqs from '../components/DashFaqs';
import DashAnalytics from '../components/DashAnalytics';

export default function Dashboard() {
  usePageTheme('dashboard');
  const location = useLocation();
  const [tab, setTab] = useState('profile');
  const { isAdmin } = useAuth();

  useEffect(() => {
    const tabFromUrl = new URLSearchParams(location.search).get('tab');
    setTab(tabFromUrl || 'profile');
  }, [location.search]);

  const adminTabs = {
    pages: <DashPages />,
    posts: <DashPosts />,
    projects: <DashProjects />,
    awards: <DashAwards />,
    experiences: <DashExperiences />,
    comments: <DashComments />,
    bookings: <DashBookings />,
    feedback: <DashFeedback />,
    faqs: <DashFaqs />,
    analytics: <DashAnalytics />,
  };

  const activePanel = tab === 'profile' ? <DashProfile /> : isAdmin ? adminTabs[tab] : null;

  return (
    <main className="min-h-screen pt-[58px]" style={{ background: 'var(--bg)', color: 'var(--text)' }}>
      <div className="grid min-h-[calc(100vh-58px)] grid-cols-1 md:grid-cols-[260px_1fr]">
        <DashSidebar activeTab={tab} />
        <section className="min-w-0 px-4 py-5 sm:px-6 lg:px-8">
          <div className="dashboard-workspace-head">
            <div>
              <p>Brian Lupao CMS</p>
              <h1>Portfolio command center</h1>
            </div>
            <div className="dashboard-workspace-actions">
              <span>{isAdmin ? 'Administrator' : 'Viewer'}</span>
              <strong>{tab.charAt(0).toUpperCase() + tab.slice(1)}</strong>
            </div>
          </div>
          <div className="mx-auto max-w-6xl">
            {activePanel || (
              <div className="rounded-xl p-8 text-center" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
                <h1 className="font-serif text-3xl italic">Dashboard area unavailable</h1>
                <p className="mt-2 text-sm" style={{ color: 'var(--text2)' }}>
                  Choose another dashboard section from the sidebar.
                </p>
              </div>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
