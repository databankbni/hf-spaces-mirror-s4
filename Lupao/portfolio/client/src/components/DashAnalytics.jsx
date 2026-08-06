import { useEffect, useState } from 'react';
import api from '../api/axios';

export default function DashAnalytics() {
  const [stats, setStats] = useState(null);
  useEffect(() => {
    Promise.allSettled([api.get('/blog'), api.get('/projects'), api.get('/awards'), api.get('/chat/stats')]).then(([posts, projects, awards, chat]) => {
      setStats({
        posts: posts.value?.data?.posts?.length || 0,
        projects: projects.value?.data?.projects?.length || 0,
        awards: awards.value?.data?.awards?.length || 0,
        questions: chat.value?.data?.totalQuestions || 0,
      });
    });
  }, []);
  const cards = stats || { posts: '...', projects: '...', awards: '...', questions: '...' };
  return <section className="dashboard-panel"><div className="dashboard-panel-head"><div><p>Overview</p><h2>Portfolio analytics</h2></div></div><div className="dashboard-metric-grid"><div><strong>{cards.posts}</strong><span>Published posts</span></div><div><strong>{cards.projects}</strong><span>Projects</span></div><div><strong>{cards.awards}</strong><span>Awards</span></div><div><strong>{cards.questions}</strong><span>Assistant questions</span></div></div><p className="dashboard-help-text">This gives a deploy-safe operational summary. When Mongo and analytics providers are enabled, these cards can be expanded into real traffic and engagement dashboards.</p></section>;
}
