import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

export default function DashFeedback() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const load = () => api.get('/feedback').then(({ data }) => setItems(data.feedback || [])).catch((err) => toast.error(err.response?.data?.message || 'Failed to load feedback')).finally(() => setLoading(false));
  useEffect(() => { load(); }, []);
  const setStatus = async (id, status) => { await api.patch(`/feedback/${id}/status`, { status }); toast.success('Feedback updated'); load(); };
  return <section className="dashboard-panel"><div className="dashboard-panel-head"><div><p>Tracker</p><h2>Feedback</h2></div><button type="button" onClick={load}>Refresh</button></div>{loading ? <p>Loading feedback...</p> : <div className="dashboard-list">{items.length === 0 && <div className="dashboard-empty">No feedback yet.</div>}{items.map((item) => <article key={item._id} className="dashboard-list-card"><div><strong>{item.subject}</strong><span>{item.type}</span><p>{item.message}</p><small>{item.status}</small></div><div className="dashboard-row-actions"><button onClick={() => setStatus(item._id, 'in progress')}>In progress</button><button onClick={() => setStatus(item._id, 'resolved')}>Resolve</button></div></article>)}</div>}</section>;
}
